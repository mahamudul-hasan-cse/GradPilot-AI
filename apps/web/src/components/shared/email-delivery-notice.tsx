import { cn } from "@/lib/utils";

type EmailDeliveryNoticeProps = {
  children: React.ReactNode;
  className?: string;
};

export function EmailDeliveryNotice({ children, className }: EmailDeliveryNoticeProps) {
  return (
    <p
      className={cn(
        "rounded-md border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-sm text-amber-900 dark:text-amber-100",
        className,
      )}
      role="note"
    >
      {children}
    </p>
  );
}
