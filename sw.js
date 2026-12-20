import { initializeApp } from "firebase/app";
import { getMessaging } from "firebase/messaging/sw";
if (self.webConfig) getMessaging(initializeApp(self.webConfig));
