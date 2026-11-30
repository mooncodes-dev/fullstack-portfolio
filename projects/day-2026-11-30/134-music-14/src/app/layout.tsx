import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "록 페스티벌 후기 사이트",
  description: "록 페스티벌 후기와 라인업을 공유하고, 페스티벌 이름으로 후기를 검색할 수 있다. 방문자가 후기에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
