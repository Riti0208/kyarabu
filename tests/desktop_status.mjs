import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile, mkdir, readdir } from "node:fs/promises";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { candidates, detect } from "../mcp/detect.mjs";

const root = await mkdtemp(join(tmpdir(), "kyarabu-status-"));
const exe = join(root,"KYARABU.exe");
process.env.KYARABU_EXE = exe;
process.env.KYARABU_BRIDGE_DIR = root;
const {desktop} = await import("../mcp/desktop.mjs");
const status = () => desktop("desktop_status", {}, () => assert.fail("unexpected launch"));
function fixture(files) {
  const header = Buffer.alloc(44);
  header.write("GDPC");
  header.writeUInt32LE(4,4);
  header.writeUInt32LE(40,32);
  header.writeUInt32LE(files.length,40);
  return Buffer.concat([header,...files.map(name=>{
    const len = Math.ceil(name.length/4)*4;
    const entry = Buffer.alloc(len+40);
    entry.writeUInt32LE(len);
    entry.write(name,4);
    return entry;
  })]);
}
try {
  assert.deepEqual(await status(),{mode:"file",state:"not_found",can_test_fighter:false});
  await writeFile(exe,"",{mode:0o700});
  const pack = join(root,"KYARABU.pck");
  await writeFile(pack,"broken");
  assert.equal((await status()).mode,"file");
  await writeFile(pack,fixture(["main.gdc"]));
  assert.equal((await status()).state,"incompatible");
  const mac = candidates("darwin",root,"")[0];
  const resources = join(mac,"..","..","Resources");
  await mkdir(join(mac,".."),{recursive:true});
  await mkdir(resources,{recursive:true});
  await writeFile(mac,"",{mode:0o700});
  const full = fixture(["desktop_bridge.gdc","cpu_benchmark.gdc"]);
  await writeFile(join(resources,"KYARABU.pck"),full);
  assert.equal((await detect([exe,mac])).bridge,mac);
  await writeFile(pack,full);
  assert.deepEqual(await status(),{mode:"desktop",state:"ready",can_test_fighter:true});
  await rm(exe);
  const session = join(root,"session.json");
  await writeFile(session, JSON.stringify({pid:process.pid,session:"a".repeat(32)}));
  assert.deepEqual(await status(),{mode:"desktop",state:"running",can_test_fighter:false});
  await writeFile(session, JSON.stringify({pid:2147483647,session:"a".repeat(32)}));
  assert.equal((await status()).mode,"file");
  assert.deepEqual((await readdir(root)).sort(),["Applications","KYARABU.pck","session.json"]);
  console.log("desktop_status OK");
} finally { await rm(root,{recursive:true,force:true}); }
