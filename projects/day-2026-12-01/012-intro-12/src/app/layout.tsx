import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 농부 도전 소개 페이지",
  description: "농부에 도전하는 과정과 키우는 작물을 소개하고, 작물 사진을 파일로 업로드할 수 있다. 방문자가 작물에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
