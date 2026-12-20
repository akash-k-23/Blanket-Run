import { forwardRef } from "react";
import { Button, type ButtonProps } from "./Button";

export type PrimaryButtonProps = Omit<ButtonProps, "variant">;

/**
 * Primary action button styled in Forest Green (#173F35).
 */
export const PrimaryButton = forwardRef<HTMLButtonElement, PrimaryButtonProps>(
  (props, ref) => <Button ref={ref} variant="primary" {...props} />
);

PrimaryButton.displayName = "PrimaryButton";
