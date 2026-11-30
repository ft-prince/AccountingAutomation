import Image from "next/image";
import Link from "next/link";
import { DEFAULT_BRAND_NAME, ROUTES } from "@/lib/routes";
import { cn } from "@/lib/utils";

/** 900×257 source; rendered height drives width. */
const LOGO_RATIO = 900 / 257;

interface RenataLogoProps {
  height: number;
  alt?: string;
  className?: string;
  /** Print and PDFs are always on white: never swap to the dark-theme wordmark. */
  lightOnly?: boolean;
}

/** §9: renataiot.com logo. The dark theme swaps to a copy with a light wordmark. */
export function RenataLogo({ height, alt = "Renata IoT", className, lightOnly = false }: RenataLogoProps) {
  const width = Math.round(height * LOGO_RATIO);
  return (
    <span className={cn("inline-flex", className)}>
      <Image src="/brand/renata-logo.png" alt={alt} width={width} height={height} priority className={cn(!lightOnly && "dark:hidden")} />
      {!lightOnly && <Image src="/brand/renata-logo-dark.png" alt={alt} width={width} height={height} priority className="hidden dark:block" />}
    </span>
  );
}

interface BrandMarkProps {
  name?: string | null;
  className?: string;
}

export function BrandMark({ name, className }: BrandMarkProps) {
  const label = name?.trim() || DEFAULT_BRAND_NAME;
  return (
    <Link href={ROUTES.dashboard} className={cn("inline-flex items-center", className)} aria-label={label}>
      <RenataLogo height={32} alt="" />
    </Link>
  );
}
