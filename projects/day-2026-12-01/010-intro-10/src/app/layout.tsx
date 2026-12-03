import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 웹디자이너 성장 소개 페이지",
  description: "웹디자이너로 성장하는 과정과 디자인 작업물을 소개하고, 작업물을 추가·수정·삭제할 수 있다. 방문자가 작업물에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
