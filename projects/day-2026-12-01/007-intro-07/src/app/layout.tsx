import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 미용사 성장 소개 페이지",
  description: "미용사로 성장하는 과정과 헤어스타일 작품을 소개하고, 스타일 사진을 파일로 업로드할 수 있다. 방문자가 스타일에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
