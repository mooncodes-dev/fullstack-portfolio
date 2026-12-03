import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "브이로그 편집자 포트폴리오",
  description: "편집한 영상 작업물과 편집 노트를 소개하고, 영상을 파일로 업로드할 수 있다. 방문자가 작업물에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
