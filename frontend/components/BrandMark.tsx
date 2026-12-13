import Image from "next/image";
import Link from "next/link";
import { env } from "@/lib/env";

export default function BrandMark({ href }: { href: string }) {
  return (
    <Link href={href} className="flex items-center gap-2.5 text-lg font-bold tracking-tight text-heading transition-opacity hover:opacity-80" aria-label={`${env.appName} home`}>
      <Image src="/brand/lingosync-icon.png" alt="" width={36} height={36} className="h-9 w-9 rounded-lg" priority />
      <span>{env.appName}</span>
    </Link>
  );
}
