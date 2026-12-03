import { expect, test } from "vitest";
import { money } from "./format.js";

test("formats dollars", () => {
  expect(money("1234.5")).toBe("$1,234.50");
  expect(money("not a number")).toBe("—");
});
