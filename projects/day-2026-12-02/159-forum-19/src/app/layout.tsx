import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "창업 모임 포럼",
  description: "창업 아이디어와 경험을 나누고, 분야 이름으로 글을 검색할 수 있다. 방문자가 글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
