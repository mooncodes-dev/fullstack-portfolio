import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "댄스 연습 기록 사이트",
  description: "댄스 장르별 연습 영상과 루틴을 기록하고, 장르 이름으로 기록을 검색할 수 있다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
