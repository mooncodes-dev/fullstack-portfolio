import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 수제 청 담그기 블로그",
  description: "직접 담그는 과일청과 발효 과정을 기록하고, 청을 추가·수정·삭제할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
