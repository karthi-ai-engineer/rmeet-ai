// The "now playing" glyph in the active row: three small bars that move only while the clip plays and freeze where
// they are when it pauses (CSS animation-play-state). Reduced motion: a still play triangle instead.
import { PlayIcon } from "../kit/Icons";

export default function NowPlaying({ playing }: { playing: boolean }) {
  return (
    <span className="wl-np" data-playing={playing ? "true" : "false"}>
      <span className="wl-eq"><i /><i /><i /></span>
      <span className="wl-np-still"><PlayIcon size={14} /></span>
    </span>
  );
}
