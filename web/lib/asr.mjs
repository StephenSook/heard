export const ASR_SOURCE =
  "https://huggingface.co/spaces/ibm-granite/granite-speech-streaming-webgpu/resolve/c3f59960a21ecac56964cf3e01dd01945c3bf173";

export const ASR_FILES = [
  "ort/ort.all.min.js",
  "ort/ort-wasm-simd-threaded.jsep.mjs",
  "ort/ort-wasm-simd-threaded.jsep.wasm",
  "granite-engine.js",
  "ctc-capture-worklet.js",
  "onnx-ctc/ctc_conformer_q4f16.onnx",
  "onnx-ctc/ctc_conformer_q4f16.onnx.data",
  "onnx-ctc/frontend_config.json",
  "onnx-ctc/mel_filters.bin",
  "onnx-ctc/stft_window.bin",
  "onnx-ctc/vocab.json",
];

export function asrRedirects() {
  return ASR_FILES.map((f) => ({
    source: "/" + f,
    destination: ASR_SOURCE + "/" + f,
    permanent: false,
  }));
}

export function micSupported({ hasGpu, userAgent }) {
  if (!hasGpu) return false;
  if (/Android|iPhone|iPad|iPod|Mobile/i.test(userAgent)) return false;
  return true;
}

export function dictationText({ committed, tentative } = {}) {
  const parts = [];
  if (typeof committed === "string" && committed.length > 0) {
    parts.push(committed);
  } else if (Array.isArray(committed) && committed.length > 0) {
    parts.push(committed.join("\n\n"));
  }
  if (tentative && typeof tentative === "string" && tentative.trim()) {
    parts.push(tentative.trim());
  }
  return parts.join(" ").replace(/\s+/g, " ").trim();
}
