type DocumentProgress = {
  status: string;
  created_at: string;
};

const PROCESSING_STATUSES = new Set(["uploaded", "queued", "processing"]);
const POLL_INTERVAL_MS = 3_000;
// Processing that has not finished by now was interrupted, so polling would never end.
const POLL_WINDOW_MS = 2 * 60_000;

export function documentsPollInterval(
  documents: DocumentProgress[] | undefined,
  now: number = Date.now(),
): number | false {
  const inProgress = documents?.some(
    (doc) => PROCESSING_STATUSES.has(doc.status) && now - new Date(doc.created_at).getTime() < POLL_WINDOW_MS,
  );
  return inProgress ? POLL_INTERVAL_MS : false;
}
