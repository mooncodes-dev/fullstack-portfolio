import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 커피 원두 탐방 블로그",
  description: "맛본 원두와 로스터리 카페를 기록하고, 원두 사진을 파일로 업로드할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
