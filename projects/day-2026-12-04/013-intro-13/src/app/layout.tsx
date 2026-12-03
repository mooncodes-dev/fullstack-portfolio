import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "독서 모임 리더의 자기소개 페이지",
  description: "독서 모임 리더의 모임 운영과 추천 책을 소개하고, 책 제목으로 소개글을 검색할 수 있다. 방문자가 추천에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
