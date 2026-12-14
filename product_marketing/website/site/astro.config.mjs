import { defineConfig } from "astro/config";
import react from "@astrojs/react";

// Static site: builds to plain files in dist/ that run on any host.
export default defineConfig({
  integrations: [react()],
  devToolbar: { enabled: false },
});
