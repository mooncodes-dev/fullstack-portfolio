import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "다큐멘터리 토론 포럼",
  description: "다큐멘터리의 주제와 메시지를 토론하고, 작품 제목으로 글을 검색할 수 있다. 글은 작성·수정·삭제가 가능하다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
