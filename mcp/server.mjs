// Local stdio only. The model supplies fighter data, never an executable or command.
import { desktop, desktopTools } from "./desktop.mjs";
import { execFile } from "node:child_process";
import { createHash } from "node:crypto";
import { access, mkdtemp, readFile, rm, stat, writeFile } from "node:fs/promises";
import { homedir, tmpdir } from "node:os";
import { isAbsolute, join } from "node:path";
import { createInterface } from "node:readline";
import { promisify } from "node:util";

const tool = {
  name: "test_fighter",
  description: "ローカルの.kyaraを強いCPU同士で標準4体と対戦させる。勝率はCPU戦の参考値。保存・調整・通信なし。",
  inputSchema: {
    type: "object", additionalProperties: false, required: ["path"],
    properties: {
      path: { type: "string", description: ".kyara の絶対パス" },
      games: { type: "integer", enum: [20, 100], default: 100 },
    },
  },
  annotations: { readOnlyHint: true, openWorldHint: false },
};

async function executable() {
  const mac = "Applications/KYARABU.app/Contents/MacOS/KYARABU";
  const paths = process.env.KYARABU_EXE ? [process.env.KYARABU_EXE] :
    process.platform === "darwin" ? ["/" + mac, join(homedir(), mac)] :
    [join(homedir(), "Games", "KYARABU", "Windows", "KYARABU.exe")];
  for (const path of paths) {
    if (isAbsolute(path) && await access(path).then(() => true, () => false)) return path;
  }
  throw Error("対応アプリがありません。KYARABU_EXE に実行ファイルの絶対パスを設定してください。");
}

async function test({path, games = 100}, signal) {
  if (typeof path !== "string" || !isAbsolute(path) || !/\.kyara$/i.test(path) || ![20, 100].includes(games))
    throw Error(".kyara の絶対パスと20または100試合を指定してください");
  const info = await stat(path);
  if (!info.isFile() || info.size > 4194304) throw Error("4MB以下のキャラファイルが必要です");
  const data = await readFile(path);
  if (data.toString("utf8", 0, 5) !== "KYARA") throw Error("キャラファイルではありません");
  const exe = await executable();
  const dir = await mkdtemp(join(tmpdir(), "kyarabu-"));
  try {
    const input = join(dir, "fighter.kyara"), log = join(dir, "result.log");
    await writeFile(input, data);
    // Older desktop builds also exit immediately. Windows GUI exports may have no stdout.
    await promisify(execFile)(exe, ["--headless", "--log-file", log, "--quit-after", "1",
      "--", "kyarabu-cpu-test", String(games), input], {signal, timeout: 165000, windowsHide: true});
    const prefix = "KYARABU_CPU_RESULT ";
    const line = (await readFile(log, "utf8").catch(() => "")).split(/\r?\n/).find(s => s.startsWith(prefix));
    if (!line) throw Error("テスト結果がありません。CPUテスト対応のデスクトップ版を使用してください。");
    const report = JSON.parse(line.slice(prefix.length));
    if (report.error) throw Error(report.error);
    if (report.hash !== createHash("sha256").update(data).digest("hex") ||
        report.games !== games || report.wins + report.draws + report.losses !== games)
      throw Error("キャラまたは試合数が一致しません");
    return report;
  } finally {
    await rm(dir, {recursive:true, force:true});
  }
}

const tools = [tool, ...desktopTools];
const send = body => process.stdout.write(JSON.stringify({jsonrpc:"2.0", ...body}) + "\n");
const pending = new Map();
async function handle({id, method, params}) {
  if (method === "notifications/cancelled") pending.get(params?.requestId)?.abort();
  if (id === undefined) return;
  const result = value => send({id, result:value});
  if (method === "initialize") {
    const versions = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];
    return result({protocolVersion: versions.includes(params?.protocolVersion) ? params.protocolVersion : versions[0],
      capabilities:{tools:{}}, serverInfo:{name:"kyarabu",version:"1.0.0"}});
  }
  if (method === "ping") return result({});
  if (method === "tools/list") return result({tools});
  if (method !== "tools/call") return send({id,error:{code:-32601,message:"Unknown method"}});
  const schema = tools.find(t => t.name === params?.name)?.inputSchema;
  const args = params?.arguments ?? {};
  if (!schema || typeof args !== "object" || Array.isArray(args) ||
      schema.required.some(k => !Object.hasOwn(args,k)) ||
      Object.keys(args).some(k => !Object.hasOwn(schema.properties,k)))
    return send({id,error:{code:-32602,message:"Invalid tool or arguments"}});
  if (pending.size) return result({isError:true,content:[{type:"text",text:"ほかの操作が実行中です"}]});
  const controller = new AbortController();
  pending.set(id, controller);
  try {
    const report = params.name === tool.name ? await test(args, controller.signal)
      : await desktop(params.name, args, executable, controller.signal);
    if (params.name === "preview_lobby") return result({content:[{type:"image",mimeType:"image/png",data:report.png}]});
    result({content:[{type:"text",text:JSON.stringify(report)}],structuredContent:report});
  } catch (error) {
    if (!controller.signal.aborted) result({isError:true,content:[{type:"text",text:error.message.slice(0,500)}]});
  } finally {
    pending.delete(id);
  }
}
const lines = createInterface({input:process.stdin});
lines.on("line", line => {
  try {
    const msg = JSON.parse(line);
    if (!msg || typeof msg.method !== "string") return send({id:null,error:{code:-32600,message:"Invalid request"}});
    void handle(msg);
  } catch { send({id:null,error:{code:-32700,message:"Parse error"}}); }
});
lines.on("close", () => { for (const c of pending.values()) c.abort(); });
