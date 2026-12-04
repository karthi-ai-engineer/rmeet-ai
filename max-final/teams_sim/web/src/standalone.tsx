// One design page as a single file you can open without the simulator (e.g. the listening styles).
// Built by: python run.py design-page (see vite.standalone.config.ts)
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { FluentProvider, teamsDarkTheme } from "@fluentui/react-components";
import { ListeningLab } from "./ListeningLab";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <FluentProvider theme={teamsDarkTheme} style={{ height: "100%" }}>
      <ListeningLab />
    </FluentProvider>
  </StrictMode>,
);
