import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 초등교사 일상 소개 페이지",
  description: "초등교사로 일하는 일상과 수업 이야기를 소개하고, 수업 사진을 파일로 업로드할 수 있다. 방문자가 이야기에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
