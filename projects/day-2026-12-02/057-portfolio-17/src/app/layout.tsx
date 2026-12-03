import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "헤어 컬러 디자이너 포트폴리오",
  description: "헤어스타일 작업물과 시술 과정을 소개하고, 스타일 사진을 파일로 업로드할 수 있다. 방문자가 스타일에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
