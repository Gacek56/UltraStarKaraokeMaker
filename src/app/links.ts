// Pages the program may open in the browser. Each one also needs its permission
// in src-tauri/capabilities/default.json ("opener:allow-open-url"); without it
// the click does nothing (test/links.test.ts compares both lists).
export const LINKS = {
  modRepo: "https://github.com/Gacek56/UltraStarKaraokeMaker",
  weights: "https://creativecommons.org/licenses/by-nc/4.0/",
  repo: "https://github.com/walterfr/UltraStarKaraokeMaker",
  instagram: "https://www.instagram.com/prof.walterfr",
  sponsors: "https://github.com/sponsors/walterfr",
  kofi: "https://ko-fi.com/walterfr",
  coffee: "https://buymeacoffee.com/walterfr",
} as const;
