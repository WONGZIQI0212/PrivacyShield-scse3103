import { useEffect, useRef, useState } from "react";
type InstallEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: string }>;
};
export function usePwa(busy: boolean) {
  const busyRef = useRef(busy);
  busyRef.current = busy;
  const [offline, setOffline] = useState(!navigator.onLine),
    [install, setInstall] = useState<InstallEvent | null>(null),
    [waiting, setWaiting] = useState<ServiceWorker | null>(null),
    [message, setMessage] = useState("");
  useEffect(() => {
    const online = () => setOffline(!navigator.onLine),
      prompt = (event: Event) => {
        event.preventDefault();
        setInstall(event as InstallEvent);
      };
    window.addEventListener("online", online);
    window.addEventListener("offline", online);
    window.addEventListener("beforeinstallprompt", prompt);
    if (!import.meta.env.PROD || !("serviceWorker" in navigator))
      return () => {
        window.removeEventListener("online", online);
        window.removeEventListener("offline", online);
        window.removeEventListener("beforeinstallprompt", prompt);
      };
    let active = true;
    const work = (event: MessageEvent) => {
        if (event.data?.type === "WORK_STATUS")
          event.ports[0]?.postMessage({ busy: busyRef.current });
      },
      changed = () => {
        if (!active) return;
        if (busyRef.current)
          setMessage(
            "App updated. Reload after your current work is saved or stopped.",
          );
        else window.location.reload();
      };
    navigator.serviceWorker.addEventListener("message", work);
    navigator.serviceWorker.addEventListener("controllerchange", changed);
    // A first installation claims clients too; reload only when replacing a controller.
    const hadController = !!navigator.serviceWorker.controller;
    let first = !hadController;
    const controller = () => {
      if (first) {
        first = false;
        return;
      }
      changed();
    };
    navigator.serviceWorker.removeEventListener("controllerchange", changed);
    navigator.serviceWorker.addEventListener("controllerchange", controller);
    void navigator.serviceWorker
      .register("/sw.js", { updateViaCache: "none" })
      .then((reg) => {
        if (!active) return;
        if (reg.waiting) setWaiting(reg.waiting);
        reg.addEventListener("updatefound", () => {
          const worker = reg.installing;
          worker?.addEventListener("statechange", () => {
            if (
              active &&
              worker.state === "installed" &&
              navigator.serviceWorker.controller
            )
              setWaiting(reg.waiting);
          });
        });
      })
      .catch(() => {
        if (active)
          setMessage(
            "Offline installation is unavailable; the online app can still be used.",
          );
      });
    return () => {
      active = false;
      window.removeEventListener("online", online);
      window.removeEventListener("offline", online);
      window.removeEventListener("beforeinstallprompt", prompt);
      navigator.serviceWorker.removeEventListener("message", work);
      navigator.serviceWorker.removeEventListener(
        "controllerchange",
        controller,
      );
    };
  }, []);
  return {
    offline,
    installAvailable: !!install,
    updateAvailable: !!waiting,
    message,
    install: async () => {
      if (!install) return;
      await install.prompt();
      await install.userChoice;
      setInstall(null);
    },
    update: () => {
      if (!busy && waiting) {
        waiting.postMessage({ type: "ACTIVATE_WHEN_IDLE" });
        setMessage("Update requested. Other open windows must also be idle.");
      }
    },
  };
}
