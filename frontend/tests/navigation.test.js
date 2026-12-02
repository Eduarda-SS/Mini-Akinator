import assert from "node:assert/strict";
import test from "node:test";
import { getInitialPage, withoutPageQuery } from "../src/app/navigation.js";

test("admin query requires a server-side session check", () => {
  assert.equal(getInitialPage("?page=admin"), "checkingAdmin");
});

test("removing the page query preserves unrelated query values and the hash", () => {
  assert.equal(
    withoutPageQuery("http://localhost:5173/?page=admin&lang=pt#top"),
    "/?lang=pt#top",
  );
});
