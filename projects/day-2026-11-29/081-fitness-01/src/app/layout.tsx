import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "새벽 수영장 기록 페이지",
  description: "새벽 수영 거리와 기록을 정리하고, 수영 기록을 추가·수정·삭제할 수 있다. 수영장 이름으로 검색할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
