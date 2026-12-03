import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "전통주 빚는 사람의 자기소개 페이지",
  description: "전통주를 빚는 사람의 막걸리와 발효 이야기를 소개하고, 술 이름으로 소개글을 검색할 수 있다. 방문자가 이야기에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
