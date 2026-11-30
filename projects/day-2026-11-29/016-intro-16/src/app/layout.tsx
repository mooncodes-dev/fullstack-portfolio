import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 연극 관람 기록 소개 페이지",
  description: "관람한 연극과 공연 후기를 소개하고, 후기를 추가·수정·삭제할 수 있다. 방문자가 후기에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
