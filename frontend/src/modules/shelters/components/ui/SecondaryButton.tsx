import { forwardRef } from "react";
import { Button, type ButtonProps } from "./Button";

export interface SecondaryButtonProps extends Omit<ButtonProps, "variant"> {
  tone?: "sage" | "outline";
}

/**
 * Secondary action button styled in Sage Green (#E7EAE5) or crisp White outline.
 */
export const SecondaryButton = forwardRef<HTMLButtonElement, SecondaryButtonProps>(
  ({ tone = "outline", ...props }, ref) => (
    <Button
      ref={ref}
      variant={tone === "sage" ? "secondary" : "outline"}
      {...props}
    />
  )
);

SecondaryButton.displayName = "SecondaryButton";
