import { defineConfig } from "astro/config";
import react from "@astrojs/react";

// The clips share the website's tokens, fonts and Max's character (../website/site/src),
// so React and Motion must load only once.
export default defineConfig({
  integrations: [react()],
  devToolbar: { enabled: false },
  vite: {
    resolve: { dedupe: ["react", "react-dom", "motion"] },
    server: { fs: { allow: [".."] } },
  },
});
