// Simulator bar: time travel (simulator only). Moves the simulated time forward for the fake Microsoft cloud AND Max
// (one shared offset), so "remind me in 1 hour" or "Monday 9:00" can be checked now. "Back to now" undoes it.
import { useEffect, useState } from "react";
import { Button, Menu, MenuItem, MenuList, MenuPopover, MenuTrigger } from "@fluentui/react-components";
import { ChevronDown12Regular } from "@fluentui/react-icons";
import { api, useLive, type SimClock } from "./api";

function label(c: SimClock | null): string {
  if (!c || Math.abs(c.offset_s) < 1) return "Time: now";
  const t = new Date(c.now).toLocaleString("en-GB", { timeZone: c.tz || "UTC", weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  const h = c.offset_s / 3600;
  return `Time: ${t} (+${h >= 10 ? Math.round(h) : h.toFixed(1)} h)`;
}

export function TimeTravel({ real, className }: { real: boolean; className?: string }) {
  const [clock, setClock] = useState<SimClock | null>(null);
  const load = () => { if (real) api.clock().then(setClock).catch(() => setClock(null)); };
  useEffect(load, [real]); // eslint-disable-line react-hooks/exhaustive-deps
  useLive((e) => { if (e.type === "clock" || e.type === "reset" || e.type === "connected") load(); }, real);
  if (!real) return null;
  const go = (to: "hour" | "tomorrow_9" | "monday_9" | "back") => api.travel(to).then(setClock).catch(() => {});
  return (
    <Menu>
      <MenuTrigger disableButtonEnhancement>
        <Button size="small" appearance="transparent" className={className} icon={<ChevronDown12Regular />} iconPosition="after"
          data-testid="time-travel">
          {label(clock)}
        </Button>
      </MenuTrigger>
      <MenuPopover>
        <MenuList>
          <MenuItem onClick={() => go("hour")} data-testid="time-plus-hour">+1 hour</MenuItem>
          <MenuItem onClick={() => go("tomorrow_9")}>Tomorrow {clock?.start ?? "09:00"}</MenuItem>
          <MenuItem onClick={() => go("monday_9")} data-testid="time-monday">Next Monday {clock?.start ?? "09:00"}</MenuItem>
          <MenuItem onClick={() => go("back")} disabled={!clock || Math.abs(clock.offset_s) < 1}>Back to now</MenuItem>
        </MenuList>
      </MenuPopover>
    </Menu>
  );
}
