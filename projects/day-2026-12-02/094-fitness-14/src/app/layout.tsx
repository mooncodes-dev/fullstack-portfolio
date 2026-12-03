import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 테니스 동호회 기록 페이지",
  description: "테니스 경기 스코어와 연습 기록을 공유하고, 상대 이름으로 기록을 검색할 수 있다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
