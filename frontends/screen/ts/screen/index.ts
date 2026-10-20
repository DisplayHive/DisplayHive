import { registerServiceWorker } from "./sw-register";
import { initCursorHider } from "./cursor-hider";
import { initWakeLock } from "./wake-lock";
import { reloadOnReleaseChange } from "./scheduled-reload";
import { initializeSocketConnection } from "./socket-connection";
import { initializeAuthentication } from "./auth_helper";
import {
  generateQRCode,
  showAdoptionOverlay,
  startAdoptionFlow,
} from "./adopt";
import { getAdoptionToken } from "./storage";
import { initDebugPanel } from "./debug-panel";
import { onMissingMediaChange, watchMissingMedia } from "./missing-media";
import { setMissingMedia } from "./status-indicator";
import { applyStageTransform } from "./rotation";
import { loadScreenPlugins } from "./plugins";
import { jumpToScene, stopSceneRotation, resumeSceneRotation } from "./content-display";

/**
 * Initialize the screen bundle.
 *
 * This runs common initialization, attempts to initialize the shared
 * Socket.IO connection, and performs lightweight startup logging.
 */
export function screenInit(): void {
  // Turn the stage straight away from the last known rotation (no flash).
  try {
    applyStageTransform();
  } catch (e) {
    console.warn("applyStageTransform failed:", e);
  }

  // Initialize debug panel first
  try {
    initDebugPanel();
  } catch (e) {
    console.warn("initDebugPanel failed:", e);
  }

  // Media that cannot be loaded are listed in the debug panel, with the content that asked for them.
  try {
    watchMissingMedia();
    onMissingMediaChange((items) => {
      window.debugPanel?.pushMissingMedia?.(items);
      setMissingMedia(items);         // the status indicator's `mim` names the content too
    });
  } catch (e) {
    console.warn("watchMissingMedia failed:", e);
  }

  // Expose scene rotation controls so debug-panel buttons can call them
  try {
    window.debugPanel = {
      ...window.debugPanel,
      jumpToScene,
      stopSceneRotation,
      resumeSceneRotation,
    };
  } catch (e) { /* intentional */ }

  // Expose functions on window BEFORE calling initializeAuthentication
  if (typeof window !== "undefined") {
    window.initializeSocketConnection =
      window.initializeSocketConnection || initializeSocketConnection;
    window.startAdoptionFlow = startAdoptionFlow;
  }

  // NOW initialize authentication - it can safely call window.initializeSocketConnection
  try {
    console.log("[Screen] Initializing authentication with adoption callbacks");
    initializeAuthentication({
      getAdoptionToken,
      generateQRCode,
      showAdoptionOverlay,
      startAdoptionFlow,
    });
  } catch (e) {
    console.warn("initializeAuthentication failed:", e);
  }

  // Note: Do NOT call initializeSocketConnection() here anymore
  // It will be called by initializeAuthentication() if devicekey exists
  // or after adoption completes

  // The screen parts of the active plugins (countdown ticker, icon and random-image resolvers …).
  void loadScreenPlugins();

  registerServiceWorker();
  initCursorHider();
  initWakeLock();
  reloadOnReleaseChange();

  // Placeholder screen logic
  console.log("ts/screen loaded");
}

