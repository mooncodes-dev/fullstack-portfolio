import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "줌바 댄스 기록 사이트",
  description: "줌바 댄스 루틴과 음악을 기록하고, 루틴 이름으로 기록을 검색할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
