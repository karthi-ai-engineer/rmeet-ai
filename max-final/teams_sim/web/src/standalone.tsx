// Design pages as single files you can open without the simulator (Max Meeting options to pick from).
// The page is chosen by <body data-page="...">; built by teams_sim/web/design_pages.py.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { FluentProvider, teamsDarkTheme } from "@fluentui/react-components";
import { ListeningLab } from "./ListeningLab";
import { HearsMaxLab } from "./HearsMaxLab";

const PAGES: Record<string, () => React.JSX.Element> = { listening: ListeningLab, "hears-max": HearsMaxLab };
const Page = PAGES[document.body.dataset.page ?? "listening"] ?? ListeningLab;

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <FluentProvider theme={teamsDarkTheme} style={{ height: "100%" }}>
      <Page />
    </FluentProvider>
  </StrictMode>,
);
