"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";
import UserMenu, { type Profile } from "@/components/dashboard/UserMenu";
import { routes } from "@/lib/routes";

const menuItems = [
  { label: "Chat", href: routes.chat, icon: "M12 15a3 3 0 0 0 3-3V6a3 3 0 1 0-6 0v6a3 3 0 0 0 3 3Zm6-3a6 6 0 0 1-12 0m6 6v3" },
  { label: "Insights", href: routes.insights, icon: "M4 19V9m5 10V5m5 14v-7m5 7V3" },
] as const;

export default function Sidebar({ brand, profile }: { brand: ReactNode; profile: Profile }) {
  const pathname = usePathname();
  const [isOpen, setIsOpen] = useState(false);

  return (
    <>
      <button
        type="button"
        onClick={() => setIsOpen(true)}
        aria-label="Open menu"
        className="btn-secondary fixed left-3 top-3 z-30 px-2.5 md:hidden"
      >
        <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <path strokeLinecap="round" d="M4 6h16M4 12h16M4 18h16" />
        </svg>
      </button>
      {isOpen && (
        <div className="fixed inset-0 z-30 bg-heading/30 backdrop-blur-sm md:hidden" onClick={() => setIsOpen(false)} aria-hidden="true" />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-72 max-w-[85vw] shrink-0 flex-col border-r border-line bg-gradient-to-b from-surface via-surface to-brand-soft/30 shadow-xl transition-transform duration-300 ease-out md:static md:w-64 md:shadow-none lg:w-72 md:translate-x-0 ${
          isOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between px-5">
          {brand}
          <button type="button" onClick={() => setIsOpen(false)} aria-label="Close menu" className="btn px-2 text-muted hover:bg-subtle md:hidden">
            <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path strokeLinecap="round" d="M6 6l12 12M18 6 6 18" />
            </svg>
          </button>
        </div>

        <nav className="min-h-0 flex-1 overflow-y-auto px-3 py-4" aria-label="Dashboard">
          <p className="px-3 pb-2 text-xs font-semibold uppercase tracking-[0.12em] text-muted">Menu</p>
          <ul className="space-y-1">
            {menuItems.map((item) => {
              const isActive = pathname === item.href;
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    onClick={() => setIsOpen(false)}
                    aria-current={isActive ? "page" : undefined}
                    className={`group flex items-center gap-3 rounded-xl px-3 py-2.5 text-[15px] font-medium transition-all duration-200 ${
                      isActive ? "bg-brand-soft text-brand-ink" : "text-muted hover:translate-x-0.5 hover:bg-subtle hover:text-heading"
                    }`}
                  >
                    <span
                      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg transition-colors duration-200 ${
                        isActive ? "bg-brand text-white shadow-sm shadow-brand/30" : "bg-subtle text-muted group-hover:bg-brand-soft group-hover:text-brand-ink"
                      }`}
                    >
                      <svg className="h-[18px] w-[18px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                        <path strokeLinecap="round" strokeLinejoin="round" d={item.icon} />
                      </svg>
                    </span>
                    {item.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="border-t border-line p-3">
          <UserMenu profile={profile} onNavigate={() => setIsOpen(false)} />
        </div>
      </aside>
    </>
  );
}
