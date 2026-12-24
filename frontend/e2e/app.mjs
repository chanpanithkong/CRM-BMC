import { spawn } from "node:child_process";
import { createServer } from "node:net";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const free = () => new Promise((done) => {
  const s = createServer().listen(0, "127.0.0.1", () => {
    const { port } = s.address();
    s.close(() => done(port));
  });
});

/** Starts the built application, on a free port if none is given. */
export async function serve(env = {}, port = undefined) {
  if (process.env.APP_URL) return { url: process.env.APP_URL, stop: () => undefined }; // one that runs already
  port ??= await free();
  const root = fileURLToPath(new URL("..", import.meta.url));
  const child = spawn(process.execPath, ["node_modules/next/dist/bin/next", "start", "-p", String(port)], { cwd: root, env: { ...process.env, ...env }, stdio: ["ignore", "ignore", "inherit"] });
  const url = `http://localhost:${port}`; // a browser keeps secure cookies for this name
  for (let i = 0; i < 100; i++) {
    if (child.exitCode !== null) throw new Error("The application did not start. Run npm run build first.");
    if (await fetch(`${url}/login`).then((r) => r.ok, () => false)) return { url, stop: () => child.kill() };
    await new Promise((r) => setTimeout(r, 300));
  }
  child.kill();
  throw new Error("The application did not answer");
}

/** The Chrome of this computer, or the program named in CHROME_PATH. */
export const browser = () => chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH, args: ["--no-sandbox"] } : { channel: "chrome" });
