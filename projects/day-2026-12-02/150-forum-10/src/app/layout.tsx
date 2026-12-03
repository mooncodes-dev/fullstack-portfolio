import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "육아 커뮤니티 포럼",
  description: "육아 정보와 고민 상담을 나누고, 주제 이름으로 글을 검색할 수 있다. 방문자가 글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
