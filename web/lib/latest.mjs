export function makeLatest() {
  let counter = 0;
  let current = null;
  return {
    next() {
      current = ++counter;
      return current;
    },
    isLatest(n) {
      return n === current;
    },
  };
}
