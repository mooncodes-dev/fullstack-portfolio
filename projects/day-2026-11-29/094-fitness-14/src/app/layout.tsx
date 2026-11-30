import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "손목 건강 운동 페이지",
  description: "손목 건강을 위한 운동과 스트레칭을 정리하고, 운동을 추가·수정·삭제할 수 있다. 방문자가 운동에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
