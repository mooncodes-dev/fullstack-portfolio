import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 앵무새 키우기 소개 페이지",
  description: "키우는 앵무새의 일상과 말 배우기를 소개하고, 앵무새 사진을 파일로 업로드할 수 있다. 방문자가 일상에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
