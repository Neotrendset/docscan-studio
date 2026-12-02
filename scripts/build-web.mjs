// Collects the static site for Cloudflare into dist/.
// Runs on Windows, macOS and Linux (Node.js 18+), no extra packages needed.
import { cpSync, mkdirSync, rmSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const dist = join(root, "dist");
const downloads = join(dist, "downloads");

rmSync(dist, { recursive: true, force: true });
mkdirSync(downloads, { recursive: true });

// 1) Static web pages (browser-only app, install guide, headers)
cpSync(join(root, "web"), dist, { recursive: true });

// 2) Installer / launcher scripts so the install guide can link to them
const scriptExts = [".sh", ".command", ".ps1", ".bat"];
const scripts = readdirSync(join(root, "scripts")).filter((f) => scriptExts.some((e) => f.endsWith(e)));
for (const file of scripts) {
  cpSync(join(root, "scripts", file), join(downloads, file));
}

console.log(`dist/ ready: web pages + ${scripts.length} download scripts`);
