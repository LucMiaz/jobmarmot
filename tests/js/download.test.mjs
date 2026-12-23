/** The download offered on the settings page must exist in the release. */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { installerFor } from "../../extension/lib/download.js";

const release = readFileSync(new URL("../../.github/workflows/release.yml", import.meta.url), "utf8");

test("each system gets a file that release.yml makes", () => {
  const cases = {
    // The first name of the processor is the one of Firefox, the others of Chrome.
    "windows-x64-setup.exe": [["win", "x86-64"]],
    "windows-arm64-setup.exe": [["win", "aarch64"], ["win", "arm64"]],
    "macos-apple-silicon.zip": [["mac", "aarch64"], ["mac", "arm64"], ["mac", "arm"]],
    "macos-intel.zip": [["mac", "x86-64"]],
    "linux-x64.tar.gz": [["linux", "x86-64"]],
  };
  for (const [file, platforms] of Object.entries(cases)) {
    assert.ok(release.includes(`\`${file}\``), file);
    for (const [os, arch] of platforms) {
      assert.deepEqual(installerFor({ os, arch }, "1.2"),
        { os, url: `https://github.com/lucmiaz/jobmarmot/releases/download/v1.2/jobmarmot-v1.2-${file}` });
    }
  }
});

test("other systems get the page with every file", () => {
  for (const [os, arch] of [["linux", "arm64"], ["win", "x86-32"], ["android", "arm64"], ["cros", "x86-64"]]) {
    assert.deepEqual(installerFor({ os, arch }, "1.2"),
      { os: "", url: "https://github.com/lucmiaz/jobmarmot/releases/latest" });
  }
});
