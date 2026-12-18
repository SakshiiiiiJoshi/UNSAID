"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

const NON_TYPING_INPUT_TYPES = new Set([
  "checkbox",
  "radio",
  "range",
  "hidden",
  "submit",
  "button",
  "reset",
  "file",
  "color",
]);

function useTypingCaret({ value, onFocus, onBlur, onChange, disabled, isTypable = true }) {
  const [focused, setFocused] = React.useState(false);
  const [uncontrolledText, setUncontrolledText] = React.useState("");

  const hasText =
    value !== undefined && value !== null
      ? String(value).length > 0
      : uncontrolledText.length > 0;

  const showIdleCaret = Boolean(isTypable && !disabled && !focused && !hasText);

  const handleFocus = (event) => {
    setFocused(true);
    if (onFocus) onFocus(event);
  };

  const handleBlur = (event) => {
    setFocused(false);
    if (onBlur) onBlur(event);
  };

  const handleChange = (event) => {
    if (value === undefined) {
      setUncontrolledText(event.target.value || "");
    }
    if (onChange) onChange(event);
  };

  return { showIdleCaret, handleFocus, handleBlur, handleChange };
}

export const Input = React.forwardRef(function Input(
  { className, type = "text", value, onFocus, onBlur, onChange, disabled, ...props },
  ref
) {
  const isTypable = !NON_TYPING_INPUT_TYPES.has(type);
  const { showIdleCaret, handleFocus, handleBlur, handleChange } = useTypingCaret({
    value,
    onFocus,
    onBlur,
    onChange,
    disabled,
    isTypable,
  });

  if (!isTypable) {
    return (
      <input
        type={type}
        ref={ref}
        value={value}
        disabled={disabled}
        onFocus={onFocus}
        onBlur={onBlur}
        onChange={onChange}
        className={className}
        {...props}
      />
    );
  }

  return (
    <div className="relative w-full">
      {showIdleCaret ? (
        <span
          aria-hidden="true"
          className="typing-caret-idle absolute left-3.5 top-1/2 -translate-y-1/2"
        />
      ) : null}
      <input
        type={type}
        ref={ref}
        value={value}
        disabled={disabled}
        onFocus={handleFocus}
        onBlur={handleBlur}
        onChange={handleChange}
        className={cn(
          "flex min-h-[46px] w-full rounded-[var(--radius-sm)] border border-[var(--border-hairline)] bg-[var(--surface-input)] px-4 py-2.5 text-base text-[var(--foreground)] placeholder:text-[var(--text-muted)] transition-colors focus-visible:border-[var(--lavender)]/60 disabled:cursor-not-allowed disabled:opacity-45",
          showIdleCaret ? "pl-[19px]" : "",
          className
        )}
        {...props}
      />
    </div>
  );
});

export const Textarea = React.forwardRef(function Textarea(
  {
    className,
    caretClassName = "left-4 top-[17px]",
    idlePaddingClass = "pl-[21px]",
    value,
    onFocus,
    onBlur,
    onChange,
    disabled,
    ...props
  },
  ref
) {
  const { showIdleCaret, handleFocus, handleBlur, handleChange } = useTypingCaret({
    value,
    onFocus,
    onBlur,
    onChange,
    disabled,
    isTypable: true,
  });

  return (
    <div className="relative w-full">
      {showIdleCaret ? (
        <span aria-hidden="true" className={cn("typing-caret-idle absolute", caretClassName)} />
      ) : null}
      <textarea
        ref={ref}
        value={value}
        disabled={disabled}
        onFocus={handleFocus}
        onBlur={handleBlur}
        onChange={handleChange}
        className={cn(
          className,
          showIdleCaret ? idlePaddingClass : ""
        )}
        {...props}
      />
    </div>
  );
});

export function Label({ className, htmlFor, ...props }) {
  return (
    <label
      htmlFor={htmlFor}
      className={cn("inline-block text-xs font-medium tracking-wide text-[var(--text-secondary)]", className)}
      {...props}
    />
  );
}
