// Stable first-party links for QR codes (film end card, deck, project page).
// A published video can't change, so its QR codes point here and only this
// file changes when a destination moves.
export const ANDROID_RELEASES = "https://github.com/StephenSook/heard/releases/latest";
export const IOS_APP_STORE = "https://apps.apple.com/app/id6844820701";

// Flip to true the day Apple approves version 1.0. Until then /get/ios shows
// the in-review page (app/get/ios/page.tsx), because the store page 404s.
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
