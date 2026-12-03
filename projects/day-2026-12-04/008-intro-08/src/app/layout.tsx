import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "반려견과 사는 1인 가구의 자기소개 페이지",
  description: "반려견과 함께 사는 1인 가구의 일상과 산책 코스를 소개하고, 산책 사진을 파일로 업로드할 수 있다. 방문자가 일상에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
