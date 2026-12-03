import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "홈스쿨링 엄마의 자기소개 페이지",
  description: "홈스쿨링 엄마의 교육 철학과 아이와의 일상을 소개하고, 활동 이름으로 글을 검색할 수 있다. 방문자가 글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
