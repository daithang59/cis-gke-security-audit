/**
 * Injects JetBrains Mono font family globally into draw.io mxfile XML
 * and scales font sizes gently (-1pt) so monospace text fits cleanly
 * inside drawio-ai-kit auto-sized frames without clipping.
 */
export function applyJetBrainsMono(xml) {
  // 1. Add defaultFontFamily on <mxGraphModel ...> for Draw.io editor defaults
  let out = xml.replace(
    /<mxGraphModel\b/,
    '<mxGraphModel defaultFontFamily="JetBrains Mono"',
  );

  // 2. Inject fontFamily=JetBrains Mono; and gently scale fontSize in every style="..."
  out = out.replace(/style="([^"]*)"/g, (_, style) => {
    let s = style;
    // Remove any existing fontFamily to avoid duplicates
    s = s.replace(/fontFamily=[^;]*;?/g, "");

    // Scale fontSize down by 1pt (14->13, 12->11, 11->10) so monospace fits neatly
    if (/fontSize=(\d+)/.test(s)) {
      s = s.replace(/fontSize=(\d+)/, (__, n) => {
        const size = Number(n);
        const next = size >= 14 ? 13 : size >= 12 ? 11 : 10;
        return `fontSize=${next}`;
      });
    } else {
      s = (s.endsWith(";") || s === "" ? s : s + ";") + "fontSize=10;";
    }

    s = (s.endsWith(";") || s === "" ? s : s + ";") + "fontFamily=JetBrains Mono;";
    return `style="${s}"`;
  });

  return out;
}
