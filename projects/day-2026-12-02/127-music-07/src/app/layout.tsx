import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "국악 감상 공유",
  description: "국악 공연과 악기 이야기를 공유하고, 악기 이름으로 검색할 수 있다. 방문자가 공연에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
