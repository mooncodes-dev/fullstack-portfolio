import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "보령 대천 해수욕장 여행 페이지",
  description: "보령 대천 해수욕장의 모래와 축제를 기록하고, 사진을 파일로 업로드할 수 있다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
