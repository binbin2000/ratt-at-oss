import { defineConfig } from "@playwright/test";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
export default defineConfig({
  webServer: {
    cwd: "..",
    command: "python -m uvicorn backend.app.main:app --port 18800",
    url: "http://127.0.0.1:18800/",
    env: {
      MEALIE_URL: "",
      MEALIE_TOKEN: "",
      OPENAI_API_KEY: "",
      DATA_DIR: mkdtempSync(join(tmpdir(), "ratt-at-oss-")),
    },
  },
});
