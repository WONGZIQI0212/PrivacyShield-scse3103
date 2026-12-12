import { Phone, MapPin, CircleHelp, Scan, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

export function Brand() {
  return (
    <div className="brand">
      <svg width="36" height="40" viewBox="0 0 36 40" aria-hidden="true">
        <defs>
          <linearGradient id="logo" x2=".75" y2="1">
            <stop stopColor="#90ffe4" />
            <stop offset="1" stopColor="#12ccac" />
          </linearGradient>
        </defs>
        <path
          d="M18 3Q10 8 3 8C3 23 6 30 18 37C30 30 33 23 33 8Q26 8 18 3Z"
          stroke="url(#logo)"
          fill="#134353"
          strokeWidth="3.4"
          strokeLinejoin="round"
        />
        <path
          d="m11 19 5 5 9-10"
          fill="none"
          stroke="white"
          strokeWidth="3.4"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      PrivacyShield
    </div>
  );
}
export function Heading({
  icon: Icon,
  title,
  children,
}: {
  icon: LucideIcon;
  title: string;
  children: ReactNode;
}) {
  return (
    <header className="page-heading">
      <span className="tile">
        <Icon />
      </span>
      <div>
        <h1>{title}</h1>
        <p>{children}</p>
      </div>
    </header>
  );
}
export function Category({ name }: { name: string }) {
  const Icon =
    name === "PHONE"
      ? Phone
      : name === "ADDRESS"
        ? MapPin
        : name === "UNCERTAIN"
          ? CircleHelp
          : Scan;
  return (
    <b className={"category " + name}>
      <Icon size={15} aria-hidden />
      {name.replaceAll("_", " ")}
    </b>
  );
}
export function Loading({ children }: { children: ReactNode }) {
  return (
    <div role="status" className="loading">
      {children}
      <i />
      <i />
    </div>
  );
}
export function Meter({
  label,
  value,
  max,
}: {
  label: string;
  value: number;
  max: number;
}) {
  return (
    <div className="meter">
      <span>{label}</span>
      <div aria-hidden>
        <i style={{ width: (max ? (value / max) * 100 : 0) + "%" }} />
      </div>
    </div>
  );
}
