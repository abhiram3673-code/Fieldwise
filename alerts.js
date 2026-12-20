import { initializeApp, getApps } from "firebase/app";
import { getMessaging, getToken, onMessage } from "firebase/messaging";
export async function subscribe(config) {
  if ((await Notification.requestPermission()) !== "granted")
    throw Error("Allow notifications in this browser first.");
  const registration = await navigator.serviceWorker.register(
    "/firebase-messaging-sw.js",
  );
  await navigator.serviceWorker.ready;
  const m = getMessaging(getApps()[0] || initializeApp(config));
  onMessage(m, (p) =>
    registration.showNotification(p.notification.title, {
      body: p.notification.body,
    }),
  );
  return getToken(m, {
    vapidKey: config.vapidKey,
    serviceWorkerRegistration: registration,
  });
}
