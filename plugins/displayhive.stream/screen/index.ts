import type { ScreenPluginHost } from "@screen/plugins";
import { startStreams, sweep, SWEEP_MS } from "./player";

export default (host: ScreenPluginHost) => {
  host.afterRender(({ element }) => startStreams(element, host.log));
  // Old content is removed when its transition ends, after the render: look again now and then.
  setInterval(sweep, SWEEP_MS);
};
