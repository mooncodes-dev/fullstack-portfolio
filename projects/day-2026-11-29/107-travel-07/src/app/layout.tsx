import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "정선 레일바이크 여행 페이지",
  description: "정선 레일바이크 코스와 풍경을 기록하고, 코스 이름으로 검색할 수 있다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
