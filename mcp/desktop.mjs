import { detect } from "./detect.mjs";
import { spawn } from "node:child_process";
import { createHash, randomBytes } from "node:crypto";
import { readFile, writeFile, rename, rm, stat, mkdtemp } from "node:fs/promises";
import { homedir, tmpdir } from "node:os";
import { join, isAbsolute } from "node:path";
import { setTimeout as wait } from "node:timers/promises";

const appData = process.platform === "darwin" ? join(homedir(), "Library", "Application Support") : process.env.APPDATA;
const dir = process.env.KYARABU_BRIDGE_DIR || (appData && join(appData, "Godot", "app_userdata", "KYARABU", "mcp"));
const digest = data => createHash("sha256").update(data).digest("hex");
const hash = {type:"string", pattern:"^[a-f0-9]{64}$"};
const path = {type:"string", description:"作成した .kyara または .kymap の絶対パス"};
function tool(name, description, properties, required, readOnlyHint) {
  return {name, description, inputSchema:{type:"object", properties, required, additionalProperties:false},
    annotations:{readOnlyHint, destructiveHint:name === "install_content", openWorldHint:name === "install_content"}};
}
export const desktopTools = [
  tool("desktop_status", "制作前にデスクトップ連携とCPUテストの可否を確認。アプリを起動せず所持作品も読みません。", {}, [], true),
  tool("preview_lobby", "起動中の「つくる」画面だけをPNGで取得。カスタムキャラや作品名が写ります。", {}, [], true),
  tool("list_content", "デスクトップ版の所持キャラ・マップ一覧と編集可否を取得。閉じていれば起動。", {}, [], true),
  tool("check_content", "ゲームでキャラ・マップを検査し、同じ作品の旧版があれば previous_hash を返す。登録しない。閉じていれば起動。", {path}, ["path"], true),
  tool("install_content", "検査済み作品をゲームに追加して選択。ログイン中は同期対象。更新時のみ現在の previous_hash 必須。", {path, hash, previous_hash:hash}, ["path","hash"], false),
  tool("export_content", "自作・編集可能な作品を一時フォルダに複製。元データは変更しない。閉じていれば起動。", {hash}, ["hash"], false),
];

async function session() {
  const file = join(dir, "session.json");
  try {
    const info = JSON.parse(await readFile(file,"utf8"));
    if (Number.isSafeInteger(info.pid) && info.pid > 0 && /^[0-9a-f]{32}$/.test(info.session)) {
      process.kill(info.pid, 0);
      return info.session;
    }
  } catch { /* no live game */ }
}

async function connect(executable, signal) {
  if (!dir) throw Error("Windows・Macの対応デスクトップ版が必要です");
  const current = await session();
  if (current) return current;
  const child = spawn(await executable(), [], {detached:true,stdio:"ignore"});
  await new Promise((resolve,reject) => { child.once("error",reject); child.once("spawn",resolve); });
  child.unref();
  for (let i=0; i<100; i++) {
    await wait(250, undefined, {signal});
    const id = await session();
    if (id) return id;
  }
  throw Error("ゲームと接続できません。対応版を起動し、タイトル画面で再試行してください");
}

export async function desktop(action, args, executable, signal) {
  if (action === "desktop_status") {
    const running = Boolean(dir && await session());
    const {found, bridge, cpu} = await detect();
    const available = Boolean(running || (dir && bridge));
    return {
      mode: available ? "desktop" : "file",
      state: running ? "running" : available ? "ready" : found ? "incompatible" : "not_found",
      can_test_fighter: Boolean(cpu),
    };
  }
  const req = {action};
  let data;
  for (const key of ["hash","previous_hash"]) {
    if (key in args && (typeof args[key] !== "string" || !/^[a-f0-9]{64}$/.test(args[key])))
      throw Error("作品のハッシュが不正です");
  }
  if ("path" in args) {
    const path = args.path;
    if (typeof path !== "string" || !isAbsolute(path) || !/\.(kyara|kymap)$/i.test(path)) throw Error("作品の絶対パスを指定してください");
    const stage = /\.kymap$/i.test(path);
    const info = await stat(path);
    if (!info.isFile() || info.size > (stage ? 12 : 16)*1048576) throw Error("作品サイズが上限を超えています");
    data = await readFile(path);
    if (data.toString("utf8",0,5) !== (stage ? "KYMAP" : "KYARA")) throw Error("形式が違います");
    req.hash = digest(data);
    if (action === "install_content" && req.hash !== args.hash) throw Error("検査後に内容が変わりました");
    if (args.previous_hash) req.previous_hash = args.previous_hash;
  } else if (action === "export_content") req.hash = args.hash;
  req.session = action === "preview_lobby" ? await session() : await connect(executable, signal);
  if (!req.session) throw Error("ゲームの「つくる」画面を開いてください");
  req.expires = Date.now()/1000 + 15;
  const base = join(dir,randomBytes(16).toString("hex"));
  try {
    if (data) await writeFile(base+".input", data, {flag:"wx",mode:0o600});
    await writeFile(base+".tmp", JSON.stringify(req), {flag:"wx",mode:0o600});
    signal.throwIfAborted();
    await rename(base+".tmp",base+".request");
    for (let i=0; i<200; i++) {
      await wait(100, undefined, {signal});
      const text = await readFile(base+".reply","utf8").catch(e => {
        if (e.code !== "ENOENT") throw e;
      });
      if (!text) continue;
      const reply = JSON.parse(text);
      if (reply.error) throw Error(reply.error);
      if (req.hash && reply.hash !== req.hash) throw Error("作品が一致しません");
      if (action === "preview_lobby") reply.png = await readFile(base+".png","base64");
      if (action === "export_content") {
        const bytes = await readFile(base+".output");
        if (digest(bytes) !== req.hash) throw Error("書き出したファイルが一致しません");
        const folder = await mkdtemp(join(tmpdir(),"kyarabu-edit-"));
        reply.path = join(folder, reply.kind === "fighter" ? "fighter.kyara" : "stage.kymap");
        await writeFile(reply.path, bytes, {flag:"wx",mode:0o600});
      }
      return reply;
    }
    throw Error("ゲームから応答がありません。再実行前に一覧で反映を確認してください");
  } finally {
    await Promise.all([".request",".input",".output",".reply",".tmp",".png"].map(ext => rm(base+ext,{force:true})));
  }
}
