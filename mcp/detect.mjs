// Read only the packaged Godot 4.7 file index. Never launch a game to probe it.
import { constants } from "node:fs";
import { access, open, stat } from "node:fs/promises";
import { homedir } from "node:os";
import { dirname, isAbsolute, join } from "node:path";

export function candidates(platform = process.platform, home = homedir(), override = process.env.KYARABU_EXE) {
  if (override) return [override];
  if (platform === "win32") return [join(home, "Games", "KYARABU", "Windows", "KYARABU.exe")];
  if (platform !== "darwin") return [];
  const app = "Applications/KYARABU.app/Contents/MacOS/KYARABU";
  return [join(home, app), "/" + app];
}

async function features(exe) {
  const pack = /\.exe$/i.test(exe) ? exe.slice(0,-4)+".pck"
    : join(dirname(exe), "..", "Resources", "KYARABU.pck");
  const file = await open(pack, "r");
  try {
    const header = Buffer.alloc(40);
    if ((await file.read(header,0,40,0)).bytesRead !== 40 ||
        header.toString("ascii",0,4) !== "GDPC" || header.readUInt32LE(4) !== 4) return {};
    const start = Number(header.readBigUInt64LE(32));
    const size = (await file.stat()).size - start;
    if (start < 40 || size < 4 || size > 4194304) return {};
    const index = Buffer.alloc(size);
    if ((await file.read(index,0,size,start)).bytesRead !== size) return {};
    const entries = new Set();
    let offset = 4;
    for (let i=0; i<index.readUInt32LE(0); i++) {
      const length = index.readUInt32LE(offset);
      offset += 4;
      if (length > 4096 || offset + length + 36 > size) return {};
      entries.add(index.toString("utf8",offset,offset+length).replace(/\0+$/, ""));
      offset += length + 36;
    }
    return {bridge:entries.has("desktop_bridge.gdc"), cpu:entries.has("cpu_benchmark.gdc")};
  } finally { await file.close(); }
}

export async function detect(paths = candidates()) {
  let found = false, bridge, cpu;
  for (const exe of paths) {
    if (!isAbsolute(exe)) continue;
    try {
      if (!(await stat(exe)).isFile()) continue;
      found = true;
      await access(exe, constants.X_OK);
      const flags = await features(exe);
      if (flags.bridge) bridge ??= exe;
      if (flags.cpu) cpu ??= exe;
      if (bridge && cpu) break;
    } catch { /* Missing, unreadable or incomplete installs cannot be used. */ }
  }
  return {found, bridge, cpu};
}

export async function executable(feature = "bridge") {
  const detected = await detect();
  if (detected[feature]) return detected[feature];
  throw Error(detected.found ? "この機能には対応版のKYARABUが必要です" :
    "アプリが見つかりません。KYARABU_EXE に実行ファイルの絶対パスを設定してください。");
}
