// Stable first-party links for QR codes (film end card, deck, project page).
// A published video can't change, so its QR codes point here and only this
// file changes when a destination moves.
export const ANDROID_RELEASES = "https://github.com/StephenSook/heard/releases/latest";
export const IOS_APP_ID = "6844820701";
export const IOS_APP_STORE = "https://apps.apple.com/app/id" + IOS_APP_ID;
// Apple's public lookup lists an app only once it is live on the store, so
// /get/ios can switch itself the day Apple approves, with no new commit.
export const IOS_LOOKUP = "https://itunes.apple.com/lookup?country=us&id=" + IOS_APP_ID;

export function isLiveOnAppStore(json) {
  return Boolean(
    json &&
      typeof json.resultCount === "number" &&
      json.resultCount > 0 &&
      Array.isArray(json.results) &&
      json.results.some((r) => String(r && r.trackId) === IOS_APP_ID),
  );
}

// A build-time switch kept as a fallback. app/get/ios/page.tsx already sends
// people to the store on its own once Apple's lookup lists the app.
export const IOS_APPROVED = false;

export function getRedirects({ iosApproved = IOS_APPROVED } = {}) {
  const out = [
    { source: "/get/android", destination: ANDROID_RELEASES, permanent: false },
  ];
  if (iosApproved) {
    out.push({ source: "/get/ios", destination: IOS_APP_STORE, permanent: false });
  }
  return out;
}
