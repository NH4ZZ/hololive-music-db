import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import vue from "@vitejs/plugin-vue";
import { defineConfig, type Plugin } from "vitest/config";
import {
  STATIC_DATA_DIRS,
  STATIC_DATA_FILES,
  resolveWhitelistedRelPath,
} from "./staticDataWhitelist.ts";

const WEB_ROOT = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(WEB_ROOT, "..");
const REPO_ROOT_PREFIX = REPO_ROOT.endsWith(path.sep) ? REPO_ROOT : `${REPO_ROOT}${path.sep}`;
const DIST_DIR = path.resolve(WEB_ROOT, "dist");
const DIST_DIR_PREFIX = DIST_DIR.endsWith(path.sep) ? DIST_DIR : `${DIST_DIR}${path.sep}`;

const MIME_BY_EXT: Record<string, string> = {
  ".json": "application/json; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".webp": "image/webp",
  ".svg": "image/svg+xml",
};

/**
 * 运行时静态数据桥接插件：
 * - dev 模式：把白名单内的 /data/* 与 /assets/* 映射到仓库根目录（零拷贝，随管线最新文件生效）；
 * - build 模式：把显式白名单文件复制到 web/dist/ 对应路径，保证 dist/ 可独立部署至 / 或 /next/。
 */
function holoStaticDataPlugin(): Plugin {
  return {
    name: "holo-static-data-bridge",

    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (!req.url || (req.method !== "GET" && req.method !== "HEAD")) {
          next();
          return;
        }
        const relPath = resolveWhitelistedRelPath(req.url);
        if (!relPath) {
          next();
          return;
        }
        const absPath = path.resolve(REPO_ROOT, relPath);
        if (!absPath.startsWith(REPO_ROOT_PREFIX) || !fs.existsSync(absPath)) {
          res.statusCode = 404;
          res.end("Not Found");
          return;
        }
        const ext = path.extname(absPath).toLowerCase();
        res.setHeader("Content-Type", MIME_BY_EXT[ext] ?? "application/octet-stream");
        res.setHeader("Cache-Control", "no-store");
        if (req.method === "HEAD") {
          res.end();
          return;
        }
        fs.createReadStream(absPath).pipe(res);
      });
    },

    closeBundle() {
      if (!fs.existsSync(DIST_DIR)) return;

      for (const relPath of STATIC_DATA_FILES) {
        const src = path.resolve(REPO_ROOT, relPath);
        if (!src.startsWith(REPO_ROOT_PREFIX) || !fs.existsSync(src)) {
          throw new Error(`[holo-static-data] 缺少关键静态数据文件：${relPath}`);
        }
        const dest = path.resolve(DIST_DIR, relPath);
        if (!dest.startsWith(DIST_DIR_PREFIX)) {
          throw new Error(`[holo-static-data] 非法目标路径：${relPath}`);
        }
        fs.mkdirSync(path.dirname(dest), { recursive: true });
        fs.copyFileSync(src, dest);
      }

      for (const dirRule of STATIC_DATA_DIRS) {
        const srcDir = path.resolve(REPO_ROOT, dirRule.relDir);
        if (!fs.existsSync(srcDir)) continue;
        const destDir = path.resolve(DIST_DIR, dirRule.relDir);
        fs.mkdirSync(destDir, { recursive: true });
        for (const entry of fs.readdirSync(srcDir, { withFileTypes: true })) {
          if (!entry.isFile()) continue;
          const relFile = `${dirRule.relDir}/${entry.name}`;
          if (!resolveWhitelistedRelPath(relFile)) continue;
          fs.copyFileSync(path.join(srcDir, entry.name), path.join(destDir, entry.name));
        }
      }
    },
  };
}

export default defineConfig({
  root: WEB_ROOT,
  base: "./",
  plugins: [vue(), holoStaticDataPlugin()],
  resolve: {
    alias: {
      "@": path.resolve(WEB_ROOT, "src"),
    },
  },
  server: {
    fs: {
      // 允许引入仓库根目录的 assets/style.css（阶段一沿用旧样式）
      allow: [REPO_ROOT],
    },
  },
  build: {
    outDir: DIST_DIR,
    emptyOutDir: true,
    // Vite 打包产物放 dist/static/，避免与白名单数据 dist/assets/ 混杂
    assetsDir: "static",
  },
  test: {
    root: WEB_ROOT,
    environment: "node",
    include: ["src/**/*.test.ts"],
  },
});
