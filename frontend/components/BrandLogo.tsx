import Image from "next/image";
import { env } from "@/lib/env";

/** The full logo (microphone, BM / Tamil / EN speech bubbles and wordmark) on its dark background. */
export default function BrandLogo({ className = "" }: { className?: string }) {
  return (
    <Image
      src="/brand/lingosync-logo.webp"
      alt={`${env.appName} logo: a microphone with BM, Tamil and EN speech bubbles`}
      width={980}
      height={760}
      className={`h-auto rounded-2xl ${className}`}
      priority
    />
  );
}
