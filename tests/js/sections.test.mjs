/** The extension finds the same sections as the application, see tests/test_palettes.py. */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { sections, withoutIcons } from "../../extension/lib/sections.js";

test("sections are recognised", () => {
  const cases = JSON.parse(readFileSync(new URL("../section_cases.json", import.meta.url), "utf8"));
  for (const [text, expected] of cases) {
    assert.deepEqual(sections(text).map(({ form, kind }) => [form, kind]), expected, text);
  }
});

test("names of icons are removed", () => {
  assert.equal(withoutIcons("chevron_left\nchevron_right\nAufgaben\n\nexpand_more\n\n• Proben open_in_new\n• arrow_drop_down"),
    "Aufgaben\n\n• Proben");
  assert.equal(withoutIcons("data_engineer\n\n\nfirst_name "), "data_engineer\n\nfirst_name ");
});
