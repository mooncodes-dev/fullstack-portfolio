import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 수영 연습 기록 페이지",
  description: "수영 영법과 거리 기록을 공유하고, 영법 이름으로 검색할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
