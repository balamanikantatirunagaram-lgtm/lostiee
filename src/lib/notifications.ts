export interface InboxNotice {
  id: string;
  match_id: string | null;
  title: string;
  body: string;
  notification_type: string;
  is_read: boolean | number;
  created_at: string;
}

export interface InboxData {
  notifications: InboxNotice[];
  unread_count: number;
}

export const UNREAD_COUNT_EVENT = "detective-unread-count";

export function noticeLink(notice: InboxNotice) {
  if (!notice.match_id) return null;
  const id = encodeURIComponent(notice.match_id);
  if (notice.notification_type === "review_requested") {
    return { href: `/verification/${id}`, label: "Review case evidence" };
  }
  if (["claim_approved", "handover_scheduled", "handover_complete"].includes(notice.notification_type)) {
    return { href: `/recovery#handover-${id}`, label: "Open handover" };
  }
  return { href: `/matches/${id}`, label: "Open match details" };
}
