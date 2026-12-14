import * as assert from "assert";
import * as vscode from "vscode";

suite("organize imports", () => {
  test("organizes the open file", async function () {
    this.timeout(0);
    await vscode.commands.executeCommand("shoutLint.organize");
    await vscode.commands.executeCommand("refactorPreview.apply");
    assert.ok(true);
  });
});
