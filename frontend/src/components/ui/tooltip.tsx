import * as React from "react";
import { cn } from "@/lib/utils";

export interface TooltipProps extends React.HTMLAttributes<HTMLDivElement> {
  /** The tooltip text to display on hover. */
  content: string;
  /** Position of the tooltip relative to the trigger. */
  side?: "top" | "bottom" | "left" | "right";
}

const Tooltip = React.forwardRef<HTMLDivElement, TooltipProps>(
  ({ className, content, side = "top", children, ...props }, ref) => {
    const positionClasses = {
      top: "bottom-full left-1/2 -translate-x-1/2 mb-2",
      bottom: "top-full left-1/2 -translate-x-1/2 mt-2",
      left: "right-full top-1/2 -translate-y-1/2 mr-2",
      right: "left-full top-1/2 -translate-y-1/2 ml-2",
    };

    return (
      <div
        ref={ref}
        className={cn("group relative inline-flex", className)}
        {...props}
      >
        {children}
        <span
          role="tooltip"
          className={cn(
            "pointer-events-none absolute z-50 hidden whitespace-nowrap rounded-md bg-primary px-3 py-1.5 text-xs text-primary-foreground shadow-md group-hover:block",
            positionClasses[side]
          )}
        >
          {content}
        </span>
      </div>
    );
  }
);
Tooltip.displayName = "Tooltip";

export { Tooltip };
