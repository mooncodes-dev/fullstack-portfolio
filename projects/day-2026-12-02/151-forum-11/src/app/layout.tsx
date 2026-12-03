import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "반려동물 모임 포럼",
  description: "반려동물 정보와 산책 모임을 나누고, 반려동물 사진을 파일로 업로드할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
