// Render formulas with the site's own KaTeX, as the browser would, and say
// which ones KaTeX rejects. Run by tools/site.py through Quarto's Deno:
//
//     quarto run tools/katex.ts <katex.min.js>  < formulas.json
//
// formulas.json: [{"where": "...", "tex": "...", "display": true}, ...].
// Prints one line per formula KaTeX cannot render, and nothing if all can.

const [script] = Deno.args;
// KaTeX's UMD build: with no module system, it sets globalThis.katex.
new Function(await Deno.readTextFile(script)).call(globalThis);
// deno-lint-ignore no-explicit-any
const katex = (globalThis as any).katex;

const formulas = JSON.parse(await new Response(Deno.stdin.readable).text());
for (const { where, tex, display } of formulas) {
  try {
    katex.renderToString(tex, { displayMode: display, throwOnError: true });
  } catch (error) {
    const message = String((error as Error).message).split("\n")[0];
    console.log(`${where}: ${message}: ${tex}`);
  }
}
