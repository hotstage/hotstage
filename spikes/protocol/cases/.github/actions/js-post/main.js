// Main step of the spike's JavaScript action: log, save state for the post
// step, and set an output. Uses only Node's standard library.
const fs = require("fs");
const who = process.env.INPUT_WHO || "unknown";
console.log(`js-post main, called by ${who}`);
fs.appendFileSync(process.env.GITHUB_STATE, `who=${who}\n`);
fs.appendFileSync(process.env.GITHUB_OUTPUT, `called-by=${who}\n`);
