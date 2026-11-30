import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "와인 테이스팅 포럼",
  description: "와인 테이스팅 경험과 추천을 토론하고, 와인 이름으로 글을 검색할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
