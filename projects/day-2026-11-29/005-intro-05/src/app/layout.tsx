import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 서핑 입문 소개 페이지",
  description: "서핑 입문 과정과 파도 타는 법을 소개하고, 연습 기록을 추가·수정·삭제할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
