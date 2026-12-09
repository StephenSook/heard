/**
 * Builds the data object for the appointment print card.
 *
 * @param {object} opts
 * @param {string|null|undefined} opts.question  - the question the user typed
 * @param {string[]} opts.words                  - clip words array
 * @param {string} opts.label                    - provenance label
 * @param {string} opts.videoId                  - YouTube video id
 * @param {number} opts.startSecond              - clip start in seconds
 * @param {string|null|undefined} opts.sourceUrl - FDA transcript URL
 * @param {string|null|undefined} opts.shareUrl  - Heard share URL
 * @returns {{ question: string|null, quote: string, label: string, links: {text:string,url:string}[] }}
 */
export function printCard({ question, words, label, videoId, startSecond, sourceUrl, shareUrl }) {
  const q = typeof question === "string" ? question.trim() : "";
  const resolvedQuestion = q.length > 0 ? q : null;

  const quote = words.join(" ");

  const ytUrl = "https://www.youtube.com/watch?v=" + videoId + "&t=" + Math.floor(startSecond) + "s";

  const links = [];
  links.push({ text: "Watch this moment", url: ytUrl });
  if (sourceUrl) links.push({ text: "FDA transcript", url: sourceUrl });
  if (shareUrl) links.push({ text: "This clip on Heard", url: shareUrl });

  return { question: resolvedQuestion, quote, label, links };
}
